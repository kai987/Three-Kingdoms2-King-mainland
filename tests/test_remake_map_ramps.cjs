'use strict';
const assert=require('node:assert/strict');
const {share}=require('../game/map-road-fit.js');
const {weights,bankDistance}=require('../game/map-roadside.js');
const main='M0 0L2.2 0L4 0L7 0L9 0L12 0L16 0';
const arm='M0 0L2 0.6L4 1.7L6 3.2L9 6L13 10';
const reverse='M13 10L9 6L6 3.2L4 1.7L2 0.6L0 0';
const flat={water:()=>0,cost:()=>1,corridor:()=>true};
function trial(other=arm,water=()=>false,field=flat,barrier=null){
 const events=[],strokes=[main,other,'M0 0L-7 0'].map(d=>({d}));
 if(barrier)strokes.push({d:barrier,directed:true});
 const result=share(strokes,field,water,new Set(),r=>events.push(r));
 if(barrier)assert.equal(result.trails[3],barrier);
 return {...result,events};
}
const angle=(a,b)=>Math.atan2(b[1]-a[1],b[0]-a[0])*180/Math.PI;
for(const path of [arm,reverse]){
 const {events,trails,stops}=trial(path);
 assert.equal(events.length,1);
 const [a,b]=events[0].ramp;
 assert.deepEqual(a.a,[4,0]);
 assert.deepEqual(a.b,b.a);
 assert.deepEqual(b.b,[9,6]);
 assert(Math.abs(angle(a.a,a.c))<25);
 assert(Math.abs(angle(a.c,a.b)-angle(b.a,b.c))<2);
 assert(Math.abs(angle(b.c,b.b)-45)<2);
 assert(stops.has('0,0'));
 assert.equal(trails[0],main);
 assert.equal((trails[1].match(/Q/g)||[]).length,2);
 assert(path===arm?trails[1].endsWith('L13 10'):trails[1].startsWith('M13 10'));
}
assert.equal(trial('M0 0L0 8L3 11').events.length,0);
assert.equal(trial(arm,(x,y)=>y>.1&&y<.5).events.length,0);
assert.equal(trial(arm,undefined,{...flat,corridor:()=>false}).events.length,0);
assert.equal(trial(arm,undefined,flat,'M4.5 0.1L4.5 2.5').events.length,0);
const fallback=trial(arm,undefined,flat,'M5 0.25L5 1.1');
assert.deepEqual(fallback.events[0].ramp[0].a,[2.2,0]);
// An actual channel spans both approaches, as opposed to one wet arm.
assert.equal(trial(arm,x=>x>.45&&x<1.45).events.length,1);
assert.equal(trial(arm,(x,y)=>x>.45&&x<1.45&&y<.08).events.length,0);
assert.deepEqual(weights([1102,584]),[1,0,0]);
assert.deepEqual(weights([914,510]),[0,1,0]);
assert.deepEqual(weights([1105,460]),[0,0,1]);
assert.deepEqual(weights([1026,292]),[0,0,0]);
const mask=Uint8Array.from({length:144},(_,i)=>+(i%12>5));
const dry=mask.slice(),distances=bankDistance(mask,12);
assert.deepEqual(mask,dry);
assert.deepEqual([...distances.slice(74,82)],[3,2,1,0,0,1,2,3]);
console.log('Map 3.19: both travel directions, G1 ramps, crossings, barriers, paired bridge and three detail areas passed');
