"""Extend the 5.54 inspection page. The archived survey and old viewer are read-only."""
import json
import shutil
import sqlite3
import sys
from pathlib import Path
import shapely as sh
import fiona
from remake.world_campaign import additions

page = Path(sys.argv[1]) if len(sys.argv)>1 else Path('build/m550/rivers/report/map556')
prior = page.parent/'map554'
output = Path('docs/verification/map-556')
page.mkdir(parents=True,exist_ok=True)
for f in prior.iterdir():
    if f.is_file() and f.name!='index.html':
        shutil.copyfile(f,page/f.name)
for file in ['survey.gpkg','navigation.tsv','topology.tsv']:
    shutil.copyfile(output/file,page/file)

scripts = []
for item in ['map-survey','map-survey-view','map-realms','map-landscape','map-gis-data','map-canal-data']:
    shutil.copyfile('game/'+item+'.js',page/(item+'.js'))
    scripts.append(f'<script src="{item}.js"></script>')
with fiona.open('docs/verification/map-554/world.gpkg',layer='district_shapes') as f:
    old = {}
    for row in f:
        g = sh.transform(sh.geometry.shape(row.geometry), lambda points: ((points-[72,50])*[26,-30]).round())
        old[row.properties['revision']] = ''.join('M'+'L'.join(f'{u:g} {v:g}' for u,v in p.exterior.coords)+'Z' for p in g.geoms)
pack=additions(json.loads(Path('game/data/campaigns/208-10.json').read_text()))
catalog={}
with sqlite3.connect(output/'survey.gpkg') as db:
    for folder in ['campaigns','supplements']:
        for file in json.loads(Path('game/data',folder,'index.json').read_text())['catalogs']:
            base=json.loads(Path('game/data',file).read_text())
            epoch=base['start_year']*100+base['start_month']
            abroad=pack['late'] if base['start_year']>=pack['late_year'] else pack
            owners={**base['initial_owners'],**abroad['initial_owners']}
            sites={site:[x,y,name,parent,owners.get(site,'neutral')] for site,x,y,name,parent in db.execute(
                'select i.site,i.x,i.y,d.name,i.parent from district_index i join district_shapes d using(version) where epoch=?',(epoch,))}
            sites['henan'][2]='洛阳（河南郡）'
            catalog[epoch]=dict(title=base['title'],sites=sites,colors=abroad['faction_colors'])
(page/'openings.json').write_text(json.dumps(dict(old=old,catalog=catalog),ensure_ascii=False,separators=(',',':')))
html=(prior/'index.html').read_text()
def replace(a,b):
    global html
    assert a in html,a
    html=html.replace(a,b)
replace('5.54','5.56')
replace('河口与港津','河海分界与郡界')
replace('<a href="world.gpkg">地理库</a>','<a href="survey.gpkg">区界与航段</a><a href="world.gpkg">5.54 底库</a><a href="navigation.tsv">航段核对</a>')
replace('<nav>', '''<nav><select id="epoch" aria-label="开局年月"></select>
<label><input type="checkbox" id="district" checked>城池区域</label>
<label><input type="checkbox" id="realm" checked>开局势力</label>
<label><input type="checkbox" id="old">原区界</label>
<label><input type="checkbox" id="lanes" checked>航道与口门</label>
<label><input type="checkbox" id="explore">待探索</label></nav><nav>''')
replace('交通线与港津','208 年道路与港津')
replace('208 年 10 月城址及注册港津，含待探索港点','山川推定界 · 选日期切换城址与开局势力')
replace('id="town"','id="town" checked')
replace('青色虚线为常设水路','点线为内河，长虚线为海路，橙色横线为口门。金色为势力界，白虚线为旧郡界')
replace('100dvh - 217px','100dvh - 254px')
replace('<script>', ''.join(scripts)+'<script>')
places={'洛阳及周边':[1051,470,78],'玄菟与辽水口':[1316,262,68],'东莱半岛':[1282,380,96],'渤海口门':[1188,345,94],
        '淮水入海':[1228,488,62],'长江口':[1270,543,55],'钱塘江口':[1273,593,48],'珠江口':[1084,831,45]}
replace('const places={','const places={'+json.dumps({s:[72+x/26,50-y/30,h] for s,(x,y,h) in places.items()},ensure_ascii=False)[1:-1]+',')
replace('const names=[',"const names=['luoyang','liaokou','peninsula','bohai','huai','yangtze','qiantang','pearl',")
replace("if($('#join').checked)", "surveyDraw();if($('#join').checked)")
replace("for(const ps of data.paths)line(ps,'#95ebfb',1.3,[5,5]);",'')
replace('for(const [a,b,s] of data.towns)', 'for(const [a,b,s] of Object.values(snapshot.sites))')
replace('if(k>1.5)', 'if(k>2.6)')
replace("data=await (await fetch('lines.json')).json();", "const openings=await (await fetch('openings.json')).json();\n initSurvey(openings);\n data=await (await fetch('lines.json')).json();")
replace('async function binary(name)',Path('tools/map-556/viewer.js').read_text()+'\nasync function binary(name)')
replace('const gates=GATES;', 'const gates='+Path('tools/map-556/mouths.json').read_text()+';')
(page/'index.html').write_text(html)
print(page, len(catalog),'openings')
