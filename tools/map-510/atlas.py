"""Assemble the updated GIS viewer using the multilingual historical notes from Map 5.07."""
from pathlib import Path
from shutil import copyfile
import json, fiona
from shapely.geometry import mapping, shape
original=Path('docs/verification/map-507/atlas')
out=Path('build/m503/public/map510')
src=Path('docs/verification/map-510/atlas')
out.mkdir(parents=True,exist_ok=True)
for path in [*src.glob('*.geojson'),src/'world.gpkg',original/'places.csv',original/'results.json',original/'relief.webp',Path('game/assets/map-426/expanded.webp')]:
    copyfile(path,out/path.name)
features=[]
for layer in ['roads','navigable']:
    with fiona.open(src/'world.gpkg',layer=layer) as db:
        for f in db:
            geom=shape(f['geometry']).simplify(.014)
            features.append(dict(geometry=mapping(geom),properties=dict(layer=layer)))
(out/'core.json').write_text(json.dumps(dict(features=features),separators=(',',':')))
html=(original/'index.html').read_text().replace('歷史地理勘察　5.07','歷史地理圖　5.10')
html=html.replace('<select id="place"',"""<div class="layers">
<label><input id="paint" type="checkbox" checked> 實機地形</label>
<label><input id="water" type="checkbox" checked> 河湖</label>
<label><input id="roads" type="checkbox" checked> 通道與渡點</label>
<label><input id="panels" type="checkbox"> 圖幅</label>
</div><select id="place" """).replace('</style>',""".layers{display:flex;gap:6px 12px;flex-wrap:wrap;margin:0 0 12px;color:var(--jade);font:14px system-ui}
.layers input{accent-color:var(--gold)}.layers label{cursor:pointer}
</style>""").replace('資料下載　','<a href="world.gpkg" download>完整 GeoPackage</a>　<a href="hydro.geojson" download>河湖</a>　<a href="routes.geojson" download>通道</a>　<a href="crossings.geojson" download>渡點</a>　')
html=html.replace('年份切換只更新史料判讀。','青線為河流，黃線為陸路，虛線為季節通道，紅圈為推定渡點。擴區線位由地形推算，未作行軍連線。年份切換只更新史料判讀。')
(out/'index.html').write_text(html)
s=(original/'atlas.js').read_text().replace('實機未擴圖。','實機沿用原點，西、北擴區分別採負 X、負 Y。')
s=s.replace('function draw(){',Path('tools/map-510/overlay.js').read_text()+'\nfunction draw(){')
s=s.replace('ctx.drawImage(image,','ctx.drawImage($(\'#paint\').checked?painting:image,')
s=s.replace(" ctx.strokeStyle='#ffe4a6';ctx.setLineDash"," overlay();\n ctx.strokeStyle='#ffe4a6';ctx.setLineDash")
s=s.replace(" await image.decode();",""" painting.src='expanded.webp';
 const layers=['core.json','hydro.geojson','routes.geojson','crossings.geojson','panels.geojson'];
 const loaded=await Promise.all(layers.map(async f=>(await fetch(f)).json()));
 features=loaded.flatMap(data=>data.features);
 await Promise.all([image.decode(),painting.decode()]);
 document.querySelectorAll('.layers input').forEach(e=>e.onchange=draw);""")
s=s.replace('新圖 X / Y','勘察圖 X / Y').replace(" (p.km2?", """ '<p class="meta">實機 X / Y　'+p.gameX.toFixed(2)+' / '+p.gameY.toFixed(2)+(p.displayX==null?'':'<br>岸上顯示　'+p.displayX.toFixed(2)+' / '+p.displayY.toFixed(2))+'</p>'+
 (p.km2?""")
s=s.replace(' mode=key;',""" mode=key;
 $('#game').href=location.protocol+'//'+location.hostname+':8976/Three-Kingdoms2-King-mainland/?map5='+(mode==='west'?'kushan':'selenga')+'#red-fleet';""")
(out/'atlas.js').write_text(s)
s=(original/'sources.html').read_text().replace('Map 5.07','Map 5.10').replace('營地與邊界尚未寫入遊戲','營地與古城為實機地理標記，牧區僅供勘察').replace('這是走廊建議，尚未定道路線位。','新圖採地形推定的通道，古代道路與渡口的精確位置待考。').replace('1:50m 公有領域資料，含近現代水庫等地物。','海岸採 1:50m，擴區河湖採 1:10m，剔除標明為水庫的地物及艾達爾湖。')
s+="""
<h2>實機及 GIS 圖層</h2>
<p>保留 Map 5.02 的 26 個圖層與通航河寬 1.5 倍。新增地點、牧地、河湖、通道、渡點與圖幅六層，均為 WGS84。古址座標與圖示座標可分開查閱。鐵爾梅茲、鄂爾渾兩處圖示移向岸上，史料定位保持原值。實機仍沿用原有戰役的勢力、城池名冊與行軍規則。</p>
<p>河湖採 <a href="https://www.naturalearthdata.com/downloads/10m-physical-vectors/10m-rivers-lake-centerlines/">Natural Earth 河流</a>及<a href="https://www.naturalearthdata.com/downloads/10m-physical-vectors/10m-lakes/">湖泊</a>。植被分區採 <a href="https://ecoregions.appspot.com/">RESOLVE Ecoregions 2017</a>。地形著色沿用 Map 5.06。通道以坡度、高程及過水成本求最小代價路徑。渡點是推定線與水面相交位置，無直接津渡史料。</p>
"""
(out/'sources.html').write_text(s)
