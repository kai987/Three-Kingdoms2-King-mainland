'use strict';
const assert=require('node:assert/strict');
const {share,gates,landings}=require('../game/map-road-fit.js');
const {survey}=require('../game/map-bridge-fit.js');
const flat={water:()=>0,cost:()=>1,corridor:()=>true};
const dry=()=>false;
const bake=(roads,wet=dry)=>{
 const events=[];
 const data=share(roads.map(d=>({d})),flat,wet,new Set(),null,{inspect:r=>events.push(r)});
 return {...data,events};
};
for(const branch of ['M0 0L0 4L0 9','M0 9L0 4L0 0']){
 const {events}=bake(['M-9 0L0 0','M0 0L9 0',branch]);
 assert.equal(events.length,1);
 const [a,b]=events[0].ramps[0];
 assert(Math.abs(a.c[1]-a.a[1])<.47*Math.abs(a.c[0]-a.a[0]));
 assert(Math.abs(b.c[0]-b.b[0])<.002);
 assert.deepEqual(a.b,b.a);
}
assert.equal(bake(['M0 0L0 8','M-5 3L8 3']).events.length,0);
const stem=['M-8 0L0 0','M0 0L15 0','M0 0L5 1L10 4L15 10'];
const {events}=bake(stem);
assert.equal(events[0].kind,'share');
assert(events[0].ramps[0][0].a[0]>1);
assert.equal(bake(stem,(_,y)=>y>.03&&y<.5).events.length,0);
const context={water:['M5 0L5 7'],cities:[[0,0],[10,2]],directed:new Set(),shared:new Set(),original:new Set(['5 1'])};
const wet=x=>x>=1&&x<=6;
for(const d of ['M0 0L5 0','M5 0L0 0']){
 const roads=[d,'M0 2L10 2'];
 const result=landings(roads,wet,context);
 assert.equal(result[1],roads[1]);
 assert.equal(survey(roads,wet,()=>true).length,2);
 assert.equal(survey(result,wet,()=>true).length,1);
 assert(!result[0].includes('5 0'));
 assert.equal(roads[0],d);
}
const fork=['M0 1L3 1L6 1','M3 1L5 1'];
assert.equal(landings(fork,dry,context)[1],'M3 1');
assert.deepEqual(landings(fork,dry,{...context,original:new Set()}),fork);
assert.deepEqual(landings(fork,dry,{...context,directed:new Set([1])}),fork);
const base=['M0 0L4 0L10 0'],sites=[[[4,0],[4,6]],[[79,2],[80,9]]];
const final=gates(base,dry,flat,{...context,sites});
assert(final[0].endsWith(' 4 6'));
assert(!final[0].includes('80 9'));
assert.deepEqual(gates(base,dry,flat,{...context,sites,directed:new Set([0])}),base);
assert.deepEqual(gates(base,dry,flat,{...context,sites:[]}),base);
console.log('Junctions, dry approaches, protected terminals, water transfers and castle roads passed');

// A road with one city and a real dock is still a blind road in the land
// overlay. Removing that road cannot change the simulation path to the dock.
const {cityRoads}=require('../game/map-road-fit.js');
const town=p=>[p,p];
const paint=(lines,sites,observe)=>cityRoads(lines,dry,flat,{sites,directed:new Set(),inspect:observe});
const network=['M0 0L4 0L8 0L12 0','M4 0L4 4L4 8','M4 4L7 4L7 8L4 4',
 'M8 0L8 -4L12 -4L12 -9','M20 0L24 4','M36 1L38 4L40 1L36 1'];
const original=network.slice();
const towns=[town([0,0]),town([12,0]),[[12,-4],[8,-4]],town([20,0])];
const ink=paint(network,towns);
assert.deepEqual(network,original);
assert.deepEqual(ink,[network[0],'M4 0','M4 4','M8 0L8 -4','M20 0','M36 1']);
assert.deepEqual(paint(network,towns.concat([town([4,8])])).slice(1,3),[network[1],'M4 4']);
assert.deepEqual(paint(network,[]),network);
const clipped=paint(['M0 0Q4 8 8 0'],[town([0,0]),town([4,4])]);
assert.equal(clipped[0],'M0 0Q2 4 4 4');
const chain='M0 0'+Array.from({length:16000},(_,j)=>'L'+(j+1)+' 0').join('');
assert.deepEqual(paint([chain],[town([0,0]),town([16000,0])]),[chain]);
console.log('City paths retain shared trunks, drop port tails and blind loops, and follow moved gates');
