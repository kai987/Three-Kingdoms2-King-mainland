'use strict';
const assert=require('node:assert/strict');
const {cityRoads}=require('../game/map-road-fit.js');
const main='M0 0L5 0L10 0L15 0L20 0L25 0L30 0L35 0L40 0';
const extra='M5 0L10 1L15 1L20 1L25 1L30 1L35 0';
const ends=[[0,0],[40,0]];
function paint(lines,towns=ends,oneWay=[]){
 const cuts=[],copy=lines.slice();
 const ink=cityRoads(lines,()=>false,{cost:()=>1},{
  sites:towns.map(p=>[p,p]),directed:new Set(oneWay),
  inspect:r=>{if(r.kind==='corridor')cuts.push(r)}
 });
 assert.deepEqual(lines,copy);
 return {ink,cuts};
}
for(const side of [extra,'M35 0L30 1L25 1L20 1L15 1L10 1L5 0']){
 const {ink,cuts}=paint([main,side]);
 assert.equal(cuts.length,1);
 assert.equal(ink[0],main);
 assert(!ink[1].includes('L'));
 // The same road set with an intermediate gate must retain the city.
 const moved=paint([main,side],[...ends,[20,1]]);
 assert.equal(moved.cuts.length,1);
 assert.equal(moved.ink[1],side);
 assert.deepEqual(paint([main,side],ends,[1]),{ink:[main,side],cuts:[]});
}
const distant='M5 0L10 7L15 10L20 11L25 10L30 7L35 0';
assert.equal(paint([main,distant]).cuts.length,0);
const arches=['M0 0L5 0Q20 -18 35 0L40 0','M5 0Q20 18 35 0'];
assert.deepEqual(paint(arches),{ink:arches,cuts:[]});
console.log('Shared corridors merge once in either direction, keep active gates and respect independent roads');
