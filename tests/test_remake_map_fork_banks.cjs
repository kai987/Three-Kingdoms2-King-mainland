'use strict';
const assert=require('node:assert/strict');
const {cityRoads}=require('../game/map-road-fit.js');
const main='M0 0L3 0L6 0L9 0L12 0L15 0L18 0L21 0L24 0';
const side='M3 0L6 0.5L9 1L12 1.5L15 3L18 6L21 9L24 12';
const sites=[[0,0],[24,0],[24,12]].map((p,i)=>[p,p,'gate'+i]);
function draw(wet,oneWay=[],gates=sites){
 const branches=[];
 const ink=cityRoads([main,side],wet,{cost:()=>1},{
  sites:gates,directed:new Set(oneWay),
  inspect:r=>{if(r.kind==='approach')branches.push(r)}
 });
 return {branches,ink};
}
const dry=()=>false;
const land=draw(dry);
assert.equal(land.branches.length,1);
assert.deepEqual(land.branches[0].pair[0].a,[12,0]);
assert.equal(land.ink[0],main);
assert(land.ink[1].includes('L24 12')&&!land.ink[1].includes('M3 0'));
// A common ford can be used, but no new junction may sit in the channel.
const river=draw(x=>x>5&&x<8);
assert.equal(river.branches.length,1);
assert.deepEqual(river.ink,land.ink);
assert.equal(draw(x=>x>=5&&x<=19).branches.length,0);
for(const i of [0,1])assert.deepEqual(draw(dry,[i]),{branches:[],ink:[main,side]});
assert.deepEqual(draw(dry,[],[...sites,[[3,0],[3,0],'gate3']]),{branches:[],ink:[main,side]});
assert.deepEqual(draw(dry),land);
console.log('Short bank forks move once, preserve gates and directed paths and recheck new water.');
