'use strict';
const assert=require('node:assert/strict');
global.window=globalThis;
const {share}=require('../game/map-road-fit.js');
const {survey}=require('../game/map-bridge-fit.js');
const {prepareRoads}=require('../game/map-landscape.js');
const flat={water:()=>0,cost:()=>1,corridor:()=>true},dry=()=>false;
const main='M0 0L3 0L6 0L9 0L12 0L14 0L28 0';
const branch='M0 0Q3 0.5 6 0.7L9 1L12 1.2L16 3L23 12';
const reversed='M23 12L16 3L12 1.2L9 1L6 0.7Q3 0.5 0 0';
const merge=(paths,field=flat,wet=dry,forks=[])=>share(paths.map(d=>({d})),field,wet,new Set(forks));
const result=merge([main,branch]);
assert.equal(result.trails[0],main);
assert.match(result.trails[1],/^M12 0Q[\d.]+ [\d.]+ 16 3L23 12$/);
assert.equal(merge([main,reversed]).trails[1],'M23 12L16 3'+result.trails[1].split('M12 0')[1].split(' 16 3')[0]+' 12 0');
assert.deepEqual(merge(['M0 0L2 0Q3 1 4 1','M4 1Q3 1 2 0L0 0L0 5']).trails,
 ['M0 0L2 0Q3 1 4 1','M0 0L0 5']);
assert.deepEqual(merge(['M0 0L10 0','M0 0L4 0L8 0L10 0']).trails,['M0 0L10 0','M0 0']);
assert.deepEqual(merge([main,'M0 0L3 0M24 3L25 3']).trails,[main,'M24 3L25 3']);
assert.deepEqual(share([{d:main},{d:branch,directed:true}],flat,dry,new Set()).trails,[main,branch]);
for(const other of ['M0 1L6 1L9 1L12 1L16 3L23 12','M0 0L0 12','M3 -1L3 1','M0 0L-12 0']){
 assert.deepEqual(merge([main,other]).trails,[main,other]);
}
assert.deepEqual(merge([main,branch],flat,dry,['3 0']).trails,[main,branch]);
assert.deepEqual(merge([main,branch],{...flat,corridor:()=>false}).trails,[main,branch]);
assert.deepEqual(merge([main,branch],flat,(x,y)=>y>.15&&y<.55).trails,[main,branch]);
// At a triple fork the middle stroke can itself be the main approach.
// A second branch can join it but cannot delete it.
const three=['M0 0L3 0L6 0L9 0L12 0L18 0L28 0',branch,'M0 0L6 -0.4L9 -1L12 -2.1L16 -5L23 -12'];
const {trails}=merge(three);
assert.equal(trails[1],branch);
assert.match(trails[0],/^M12 1.2Q.*L28 0$/);
assert.match(trails[2],/^M6 0.7Q.*L23 -12$/);
assert.equal(trails.filter(t=>t.startsWith('M0 0')).length,1);
const wet=x=>x>1&&x<11;
const decks=['M0 0L6 0','M6 0L12 0'];
const junction=merge([...decks,'M6 0L9 0L12 0'],flat,wet);
assert.deepEqual(junction.trails,[...decks,'M6 0']);
assert.equal(survey(junction.trails,wet,()=>true).length,1);
assert.equal(survey(junction.trails,wet,()=>true,junction.stops).length,2);
let fits=0,paint=0;
global.GameBridgeBanks=true;
global.GameRoadFit={survey:()=>flat,fit:ps=>'L'+ps.slice(1).map(p=>p.join(' ')).join('L'),share(...args){fits++;return share(...args)}};
global.GameBridgeFit={registered:()=>false,banks:()=>dry,align:(p,d)=>d,
 paint(layer,projection,trails,marked,stops){
  paint++;assert.equal(projection,'eqc');assert(stops instanceof Set);
  assert.deepEqual(trails,layer.map(r=>r.curve.slice(6,-2)));
 }};
function scene(d){
 const layer=[{getAttribute:()=>d,setAttribute(){},style:{setProperty(k,v){if(k==='--trail')layer[0].curve=v}}}];
 const svg={dataset:{projection:'eqc'},querySelectorAll:key=>key.includes('bridge')?[]:layer,querySelector:()=>layer};
 for(const local of [false,true,true,false,true])prepareRoads(svg,local);
 assert.equal(layer[0].curve,'path("'+d+'")');
}
scene('M1 2L10 4');
scene('M1 2L10 9');
assert.deepEqual([fits,paint],[2,2]);
console.log('Road sharing: reversed curves, duplicate heads, barriers, forks, arrows, bridge stops and one pass per scene passed');
