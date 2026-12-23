// Compile a separate viewer with the exact 4.10 renderer. Require unique
// integration points so a changed baseline fails the replay explicitly.
'use strict';
const fs=require('node:fs'),assert=require('node:assert/strict');
const read=f=>fs.readFileSync(__dirname+'/'+f,'utf8');
const emit=(f,s)=>fs.writeFileSync('build/m411/public/'+f,s);
function plug(s,hook,value){
 assert.equal(s.split(hook).length,2,hook);
 return s.replace(hook,()=>value);
}
let html=read('../map-410/index.html').replaceAll('4.10','4.11').replaceAll('地形勘察','水陆考证');
html=plug(html,'<div id="map">',read('toolbar.html')+'<div id="map">');
html=plug(html,'<div class="hint">','<div class="mapkey" id="key"></div><div class="hint">');
html=plug(html,'<aside>','<aside>'+read('panel.html'));
html=plug(html,'id="roads" checked','id="roads"');
html=plug(html,'点击查值','点选水道或标记看依据 · 空白处查值');
html=plug(html,'现代地表参考 · 历史剧本坐标','现代地表参考 · 历史线位推定');
emit('index.html',html);
emit('atlas.css',read('../map-410/atlas.css')+'\n'+read('study.css'));
let js=read('../map-410/atlas.js');
js=plug(js,"if($('water').checked)ctx.drawImage(sea,0,0,scale,h);","if($('water').checked)study.paintWater(h);");
js=plug(js,' ctx.restore();\n if(zoom===1',' study.paintLines();\n ctx.restore();\n if(zoom===1');
js=plug(js,'const markers=[];','const markers=study.paintPins();');
js=plug(js,'if(!$(p.layer).checked)continue;', "if(p.layer==='ports'||!$(p.layer).checked)continue;");
js=plug(js,'if(selected&&(!selected.layer','if(selected&&!selected.study&&(!selected.layer');
js=plug(js,'function selectAt(x,y){','function selectAt(x,y){\n if(study.pick(x,y))return;');
js=plug(js,'if($(p.layer).checked){',"if(p.layer!=='ports'&&$(p.layer).checked){");
js=plug(js,"$(p.layer).checked=true;[cx,cy]", "$(p.layer).checked=true;if(p.layer==='ports')study.byPort(p.id);[cx,cy]");
js=plug(js,'waterLayer();recolor();controls();ready=true;read(points.find(t=>t.id===\'taishan\'));',
 "waterLayer();recolor();await study.init();controls();ready=true;study.start();");
js=plug(js,"const isWet=$('water').checked", "const isWet=study.useMask()&&$('water').checked");
js=plug(js,'init().catch(e=>',read('study.js')+'\ninit().catch(e=>');
emit('atlas.js',js);
let server=read('../map-410/serve.cjs').replace('8962','8963');
server=plug(server,"'atlas.js'","'atlas.js','history.geojson','catalog.json','d22-208.gpkg'");
server=plug(server,"geojson:'application/geo+json'","gpkg:'application/geopackage+sqlite3',geojson:'application/geo+json'");
emit('serve.cjs',server);
