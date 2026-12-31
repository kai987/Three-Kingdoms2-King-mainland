'use strict';
// Offline builds cannot depend on the survey workstation. Check the installed
// bytes against the last independently decoded hydrology run. For new art see
// docs/map-development.md and run the GIS + decoded-image checks first.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const {createHash}=require('node:crypto');
const {areas,evidence,survey}=require('../gis/map-contract.json');
const project=path.resolve(__dirname,'..');
function table(name,folder=evidence){
 return fs.readFileSync(path.join(project,folder,name+'.tsv'),'utf8').trim().split('\n').slice(1).map(r=>r.split('\t'));
}
const seasons=['spring','summer','autumn','winter'];
const views=['detail','expanded','world'];
const expected=new Set();
for(const region of areas)for(const season of seasons)for(const view of views)expected.add([region,season,view].join('/'));
const baseline=new Set(areas),surveyed=new Set(areas);
for(const [area,season,view,,,joined] of table('water-checks')){
 if(view==='GIS'){
  assert(joined==='0'?baseline.delete(area):joined==='1'&&surveyed.delete(area),area);
  continue;
 }
 const key=[area,season,view].join('/');
 assert(expected.delete(key),key);
 assert.equal(joined,'1',key);
}
assert.equal(baseline.size+surveyed.size,0);
assert.equal(expected.size,0,[...expected].join(', '));
const installed=new Map(seasons.map(s=>[s,new Set()]));
const changed=table('assets','docs/verification/map-564');
assert.equal(changed.length,12);
const previous=table('assets');
for(const [season,panel,old] of changed){
 assert(seasons.includes(season)&&['world','expanded','eqc-6-5'].includes(panel));
 const match=previous.find(r=>r[0]===season&&r[1]===panel);
 if(panel!=='eqc-6-5')assert.equal(match[3],old);
}
// Keep the history of both overview replacements. Detail tiles in the
// previous layers still ship and must retain their independent digests.
const latest=table('assets',survey.punjab);
const panels=['eqc-0-3','world','expanded'];
assert.equal(latest.length,12);
for(const [season,panel,old] of latest){
 assert(seasons.includes(season)&&panels.includes(panel));
 if(panel!=='eqc-0-3')assert.equal(changed.find(r=>r[0]===season&&r[1]===panel)[3],old);
}
const detail=[...previous,...changed].filter(r=>!['world','expanded'].includes(r[1]));
const baseAssets=[...detail,...latest], current=table('assets',survey.estuary);
assert.equal(current.length,16);
for(const [season,panel,old] of current){
 assert(seasons.includes(season)&&['eqc-6-5','eqc-7-5','world','expanded'].includes(panel));
 const oldRow=baseAssets.find(r=>r[0]===season&&r[1]===panel);
 if(oldRow)assert.equal(oldRow[3],old);
 else assert.equal(panel,'eqc-7-5');
}
const prior=baseAssets.filter(r=>!current.some(c=>c[0]===r[0]&&c[1]===r[1])).concat(current);
const hebei=table('assets',survey.hebei);
assert.equal(hebei.length,16);
for(const [season,panel,old] of hebei){
 assert(seasons.includes(season)&&['eqc-6-2','eqc-7-2','world','expanded'].includes(panel));
 const oldRow=prior.find(r=>r[0]===season&&r[1]===panel);
 if(oldRow)assert.equal(oldRow[3],old);
 else assert(panel.startsWith('eqc-'));
}
for(const [season,panel,,sha,,size] of prior.filter(r=>!hebei.some(c=>c[0]===r[0]&&c[1]===r[1])).concat(hebei)){
 const group=installed.get(season);
 assert(group&&!group.has(panel),season+'/'+panel);
 const file=path.join(project,'game/assets/map-426',season==='autumn'?'':season,panel+'.webp');
 const bytes=fs.readFileSync(file);
 assert.equal(bytes.length,+size,file);
 assert.equal(createHash('sha256').update(bytes).digest('hex'),sha,file);
 group.add(panel);
}
const autumn=installed.get('autumn');
assert(autumn.has('expanded')&&autumn.has('world'));
for(const group of installed.values())assert.deepEqual(group,autumn);
const windows=table('probes');
assert.deepEqual(new Set(windows.map(r=>r[0])),new Set(areas));
const edges=new Map(seasons.map(s=>[s,new Set()]));
for(const [season,tile,side,other,pixels] of table('seams')){
 assert(autumn.has(tile)&&+pixels>0,tile);
 assert(other==='baseline'||autumn.has(other),other);
 const key=tile+'/'+side;
 assert(!edges.get(season).has(key),key);
 edges.get(season).add(key);
}
assert(edges.get('autumn').size>0);
for(const set of edges.values())assert.deepEqual(set,edges.get('autumn'));
console.log('Water checks',areas.length*views.length*seasons.length,'seasonal views,',autumn.size*seasons.length,'files');

// Any road registration or surveyed mask change requires repeating the
// segment/water intersections and decoded seasonal probes on the GIS host.
require('../game/map-gis-data.js');
const roads=globalThis.GameGISData.roads;
const digest=bytes=>createHash('sha256').update(bytes).digest('hex');
assert.equal(digest(JSON.stringify(roads)),'79d52ce92310e96affe9926c8971998d68181e86d032c44e630d918ce04d7c65',
 'Roads changed. Repeat tools/punjab/check.py before accepting the new road geometry.');
for(const [file,sha] of [
 [evidence+'/water.tif','b98bfc0d7d1bcc631847fb4c29ecc35588690a6c0b5a4e953d4ec7dd69491913'],
 [survey.guangxin,'1a1055e0f644d7f49951b7c2b30fb7b1f74a781bcd5f55aacbeab898e4b4a454'],
 [survey.hebei+'/rivers.tif','d4bb837881f2b31bc91749cf2bccdc000e6236741d054decb8753155a576b6ef'],
 [survey.estuary+'/delta.tif','6045c8d6a1a399f63bf4365928f6b87b66e7814bfd4f40f1ee9cf666b92d7863'],
 [survey.punjab+'/punjab.tif','e9a8e5cff639756feec93e8188a993aca26a4d9c19f398d3d8b2490421c62631'],
 [survey.punjab+'/channels.json','ac0d8d6e76fab440e2efeedf83ee6d2a0a5cee484b93c63ddc1b9663eccfb4f2']
])assert.equal(digest(fs.readFileSync(path.join(project,file))),sha,file);
const [start,end,pieces]=roads[520];
assert.deepEqual([start,end],['taxila','mathura']);
assert.equal(pieces.length,11);
for(const [i,[wet,line]] of pieces.entries()){
 assert.equal(wet,i%2);
 if(i)assert.deepEqual(line[0],pieces[i-1][1].at(-1));
 if(wet)assert(Math.hypot(line.at(-1)[0]-line[0][0],line.at(-1)[1]-line[0][1])>=1.1);
}
const targets=new Set(),breaks=[];
for(const river of ['Jhelum','Chenab','Ravi','Beas','Sutlej']){
 for(const version of ['before','after'])targets.add([version,'GIS',river].join('/'));
 for(const season of seasons)for(const panel of panels)targets.add([season,panel,river].join('/'));
}
for(const [version,panel,river,joined,dry,samples] of table('probes',survey.punjab)){
 const key=[version,panel,river].join('/');
 assert(targets.delete(key),key);
 assert.equal(samples,'129',key);
 if(version==='before'){
  if(joined==='0')breaks.push(river);
 }else assert.deepEqual([joined,dry],['1','0'],key);
}
assert.deepEqual(breaks.sort(),['Beas','Ravi']);
assert.equal(targets.size,0);
console.log('Punjab: 5 ferries, 60 seasonal river views and 5 restored GIS profiles');

// The registered edges, road breaks and independent water receipts travel together.
const deltaFile=name=>JSON.parse(fs.readFileSync(path.join(project,survey.estuary,name+'.json'),'utf8'));
require('../game/map-shores.js');
const hebeiFile=name=>JSON.parse(fs.readFileSync(path.join(project,survey.hebei,name+'.json'),'utf8'));
const revisedSurface=hebeiFile('surface');
const overlay=deltaFile('interfaces');
for(const key of ['dry','wet']){
 const cells=revisedSurface[key];
 assert(cells.every(i=>i%1092>=682&&i%1092<=735&&Math.floor(i/1092)>=307&&Math.floor(i/1092)<=359));
 overlay.surface[key]=overlay.surface[key].concat(cells).sort((a,b)=>a-b);
}
for(const [tableName,entries] of Object.entries(overlay)){
 for(const [id,line] of Object.entries(entries))assert.deepEqual(globalThis.GameShores[tableName][id],line);
}
const edgesMeasured=deltaFile('arcs');
assert(edgesMeasured.some(([id])=>id===402));
for(const [id,,count,prior,now] of edgesMeasured){
 assert.equal(globalThis.GameShores.arcs[id].length,count*2);
 assert(now<prior);
}
for(const row of deltaFile('crossings')){
 const [a,b,legs]=roads[row.index];
 assert.deepEqual([a,b],[row.source,row.target]);
 assert.deepEqual(legs.filter(([wet])=>wet).map(([,line])=>[line[0],line.at(-1)]),row.crossings);
}
const witnesses=new Set(['GIS',...seasons.flatMap(s=>views.map(v=>s+'-'+v))]);
const branches=new Set([...witnesses].flatMap(p=>['tan-mouth','west-mouth','panyu','east-mouth'].map(k=>p+'/'+k)));
for(const [view,branch,n,dry,lost] of table('channels',survey.estuary)){
 assert(branches.delete(view+'/'+branch)&&+n>=300&&+dry===0&&+lost===0);
}
const divides=new Set(witnesses);
for(const [view,link,separate,west,east,main,dry,lost] of table('divide',survey.estuary)){
 assert(divides.delete(view)&&+link===0&&+separate===1&&+dry===0&&+lost===0);
 assert(+west>700&&+east>500&&+main>1000);
}
assert.equal(divides.size,0);
for(const [view,n,wet,joined] of table('shipping',survey.estuary)){
 assert(witnesses.delete(view)&&+n>2500&&n===wet&&wet===joined);
}
assert.equal(witnesses.size+branches.size,0);
const dated=table('epochs',survey.estuary);
assert.equal(new Set(dated.map(row=>row[0])).size,30);
for(const [,,,hefei,shouchun,contact] of dated)assert(+hefei<+shouchun&&contact==='True');
console.log('Pearl delta: 13 source and decoded views, four tidal passages, 30 district epochs');

// Two upstream axes, two independently traced outlets, unchanged sea services.
const cuts=hebeiFile('crossings');
for(const row of cuts){
 const [a,b,legs]=roads[row.index];
 assert.deepEqual([a,b],[row.source,row.target]);
 assert.deepEqual(legs.filter(([wet])=>wet).map(([,line])=>[line[0],line.at(-1)]),row.crossings);
}
const routes=hebeiFile('routes'), data=globalThis.GameGISData;
assert.equal(routes.regular.length,10);
assert.equal(routes.exploration.length,17);
assert.deepEqual(routes.regular,data.voyages.filter(v=>v.group==='sea'&&[v.from,v.to].includes('bohai')));
assert.deepEqual(routes.exploration,data.voyages.filter(v=>v.stops.includes('bohai@992,184')));
assert(!data.voyages.some(v=>v.parts.some(([k])=>k===routes.southLink)));
assert.equal(data.paths[routes.southLink][1].length,73);
assert.deepEqual(data.dates['27911'].sites.changshan[0],[1104.94,357.36]);
assert.deepEqual(roads[32][2][3][1].slice().reverse(),roads[322][2][1][1]);
const profiles=['hutuo','zhang'].flatMap(name=>[1,2,3].map(i=>name+'-'+i));
const checklist=rows=>new Set(['GIS',...seasons.flatMap(s=>views.map(v=>s+'-'+v))].flatMap(view=>rows.map(r=>view+'/'+r)));
const widths=checklist(profiles);
const connections=checklist(profiles.concat(['941,165:992,184','941,165:956,135','956,135:993,155',
 '831,198:879,168','863,224:941,165','879,168:956,135','south-sea']));
for(const [view,reach,n,,dry,lost] of table('channels',survey.hebei)){
 assert(connections.delete(view+'/'+reach)&&+n>100&&+dry===0&&+lost===0);
}
for(const [view,reach,n,prior,now] of table('widths',survey.hebei)){
 assert(widths.delete(view+'/'+reach)&&+n>=50&&+now>0&&+now<+prior);
}
assert.equal(connections.size+widths.size,0);
const local=table('local',survey.hebei);
assert.equal(local.length,169);
assert(local.every(([, , ,now])=>+now===1));
const reaches=JSON.parse(fs.readFileSync(path.join(project,survey.hebei,'reaches.geojson'))).features;
assert.deepEqual(reaches.map(f=>f.properties.key).sort(),profiles.slice().sort());
for(const {properties:p} of reaches){
 assert.equal(p.scale,1);
 assert.equal(p.width,p.base);
 assert(Math.abs(p.priorWidth-1.5*p.base)<1e-6);
}
console.log('Hutuo and Zhang: six original-width reaches, two mouths and shared Zhending ferry verified');
