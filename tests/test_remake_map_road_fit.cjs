'use strict';
const assert=require('node:assert/strict');
global.window=globalThis;
for(const file of ['map-registration','map-geography','land-chart','world-chart','project-map','map-extent','map-road-field'])require('../game/'+file+'.js');
const {survey,fit}=require('../game/map-road-fit.js');
const {prepareRoads}=require('../game/map-landscape.js');
const world=survey('eqc'),local=survey('laea');
for(const p of [[679,455],[720,420],[1200,600],[314,130]]){
 const q=GameMapExtent.fromBase(p);
 assert.equal(world.water(q),local.water(p));
 assert.equal(world.cost(q),local.cost(p));
}
const points=[[0,0],[40,0]],free=()=>1;
function controls(field,lock=free){
 const d=fit(points,{safe:()=>true,water:()=>0,...field},lock);
 assert.match(d,/40 0$/);
 assert(!d.includes('NaN'));
 return [...d.matchAll(/Q([-\d.]+) ([-\d.]+) /g)].map(m=>m.slice(1).map(Number));
}
const grade=([,y])=>Math.abs(y-4)*2;
const valley=controls({cost:grade});
assert(valley.some(([x,y])=>x>8&&x<32&&y>3));
const waterside=controls({cost:grade,water:([,y])=>y>=1&&y<=2?1:0,
 safe:(a,b,c)=>[a,b,c].every(([,y])=>y<1)});
assert(!waterside.some(([,y])=>y>=1),'No jump to a low valley across a channel');
const bridge=controls({cost:grade},x=>Math.abs(x-20)<=5?0:1);
assert(bridge.filter(([x])=>Math.abs(x-20)<4).every(([,y])=>y===0));
assert.deepEqual(points,[[0,0],[40,0]]);
assert.equal(fit([[1,1],[1,2]],world,free),'L1 2');

function scene(projection,paths){
 let scans=0,writes=0;
 const rows=paths.map(d=>({
  d,getAttribute(){return this.d},setAttribute(k,v){if(k==='d')this.d=v},
  style:{setProperty(k,v){assert.equal(k,'--trail');this.curve=v;writes++}}
 }));
 const svg={dataset:{projection},querySelectorAll(key){scans++;return key.includes('bridge')?[]:rows}};
 for(const local of [false,true,true,false,true])prepareRoads(svg,local);
 assert.equal(scans,2);
 assert.equal(writes,paths.length);
 for(const n of rows)assert.doesNotMatch(n.style.curve,/NaN|Infinity/);
 return rows.map(r=>r.d);
}
const paths=['M1103.7 365.1L1104.694 373.472','M1103.7 365.1L1103.731 395.64L1104.74 401.4'];
const merged=scene('eqc',paths);
assert.notEqual(merged[1],paths[1]);
assert(merged[0].includes(merged[1].slice(1).split('L')[0]));
assert.deepEqual(scene('eqc',[paths[1]]),[paths[1]],'Changed availability reconstructs the complete remaining exit');
scene('laea',['M679 455L710 462']);
console.log('Terrain fitting: two projections, shoulder clearance, bridge anchors, shared departure, scene invalidation and one pass per scene passed');
