'use strict';
// Offline builds cannot depend on the survey workstation. Check the installed
// bytes against the last independently decoded hydrology run. For new art see
// docs/map-development.md and run the GIS + decoded-image checks first.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const {createHash}=require('node:crypto');
const {areas,evidence}=require('../gis/map-contract.json');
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
for(const [season,panel,,sha,,size] of [...previous.filter(r=>!['world','expanded'].includes(r[1])),...changed]){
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
