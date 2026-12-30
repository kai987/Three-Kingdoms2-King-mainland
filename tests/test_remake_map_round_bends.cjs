'use strict';
const assert=require('node:assert/strict');
const {cityRoads}=require('../game/map-road-fit.js');
const dry=()=>false,flat={cost:()=>1};
const sites=[[0,0],[8,8]];
const roads=['M0 0L0 4L0 8','M0 8L4 8L8 8'];
function draw(paths,points=sites,wet=dry,directed=new Set()){
 const edits=[];
 const ink=cityRoads(paths,wet,flat,{sites:points.map(p=>[p,p]),directed,inspect:r=>{
  if(r.pair)edits.push(r);
 }});
 return {ink,edits};
}
function check(result){
 const {ink,edits}=result;
 assert.equal(edits.length,1);
 const {start,pair:[a,b]}=edits[0];
 assert.deepEqual(start,[0,8]);
 assert.deepEqual(a.b,b.a);
 // A shared forward tangent, including when one stroke is reversed.
 const u=a.b.map((x,i)=>x-a.c[i]),v=b.c.map((x,i)=>x-b.a[i]);
 assert(u[0]*v[0]+u[1]*v[1]>0);
 assert(Math.abs(u[0]*v[1]-u[1]*v[0])<.003);
 assert(!ink.some(d=>/[ML]0 8(?:[MLQ]|$)/.test(d)));
 assert(ink.join('').includes(a.b.join(' ')));
}
for(const paths of [roads,roads.slice().reverse(),[roads[0],'M8 8L4 8L0 8']]){
 const copy=paths.slice();
 check(draw(paths));
 assert.deepEqual(paths,copy);
 assert.deepEqual(draw(paths,[...sites,[0,8]]).ink,paths);
 assert.deepEqual(draw(paths,sites,dry,new Set([0])).ink,paths);
}
const fork=[...roads,'M0 8L-4 8'];
assert.deepEqual(draw(fork,[...sites,[-4,8]]).ink,fork);
const landing=draw(roads,sites,(_,y)=>y>=7.95);
check(landing);
assert.equal(landing.edits[0].kind,'fillet');
assert(landing.edits[0].landing);
console.log('Through bends round once in both stroke directions and respect gates, branches and one-way roads');
