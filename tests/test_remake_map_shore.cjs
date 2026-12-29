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
for(const [season,panel,,sha,,size] of [...detail,...latest]){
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
assert.equal(digest(JSON.stringify(roads)),'ca92ebb2264a26451e0f1f723fc662215843d83f39ab8004ddd3f561db8e60e6',
 'Roads changed. Repeat tools/punjab/check.py before accepting the new road geometry.');
for(const [file,sha] of [
 [evidence+'/water.tif','b98bfc0d7d1bcc631847fb4c29ecc35588690a6c0b5a4e953d4ec7dd69491913'],
 [survey.guangxin,'1a1055e0f644d7f49951b7c2b30fb7b1f74a781bcd5f55aacbeab898e4b4a454'],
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
