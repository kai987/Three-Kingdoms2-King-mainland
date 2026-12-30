'use strict';
const assert=require('node:assert/strict');
const {cityRoads}=require('../game/map-road-fit.js');
const flat={cost:()=>1};
const sites=[[0,8],[6,2]].map(p=>[p,p]);
const approaches=['M0 8Q0 5 0 0','M0 0L1 2Q2 4 3 3Q4 2 6 2'];
for(const roads of [approaches,approaches.slice().reverse()]){
 const turns=[];
 const fixed=cityRoads(roads,(_,y)=>y<1,flat,{sites,directed:new Set(),inspect:r=>{
  if(r.kind==='bend')turns.push(r);
 }});
 assert.equal(turns.length,1);
 assert.deepEqual(turns[0].start,[0,0]);
 assert(fixed.every(d=>!d.match(/[ML]0 0(?:[MLQ]|$)/)));
 for(const {a,c,b} of turns[0].pair){
  for(let i=0;i<=64;i++){
   const t=i/64;
   assert((1-t)**2*a[1]+2*(1-t)*t*c[1]+t*t*b[1]>1.28);
  }
 }
 assert.deepEqual(cityRoads(roads,()=>false,flat,{sites,directed:new Set([0])}),roads);
 assert.deepEqual(cityRoads(roads,()=>false,flat,{sites:[...sites,[[0,0],[0,0]]],directed:new Set()}),roads);
}
console.log('Bank bends remove the overshoot in either stroke order, preserve gates and one-way roads');
