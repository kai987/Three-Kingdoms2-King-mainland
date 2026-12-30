'use strict';
const fs=require('fs'),assert=require('assert/strict'),sharp=require('sharp');
const p=require('../../../build/d22/plan.json'),scene=require('../../../build/d22-paint/placed.json');
const shore=fs.readFileSync('build/d22/banks.raw');
const wet=([x,y])=>x>=0&&x<1248&&y>=0&&y<1200&&!!shore[(y|0)*1248+(x|0)];
for(const [type,total] of [['towns',28],['ports',15],['boats',7]]){
 const list=p[type];
 assert.equal(list.length,total);
 assert.equal(scene[type].length,total);
 let err=0;
 list.forEach(({p},i)=>{
  const q=scene[type][i];
  for(let j=0;j<2;j++)err=Math.max(err,Math.abs(p[j]-q[j])*4);
  assert.equal(wet(q),type!=='towns');
 });
 assert(err<=.50001);
 console.log(type,total,'max single-axis pixel rounding',err.toFixed(3));
}
assert.deepEqual(scene.roads,p.lines.map(r=>r.i));
assert.equal(scene.roads.length,105);
assert.equal(scene.spans.length,28);
assert.deepEqual(scene.spans,p.decks.map(({a,z})=>({a,z})));
for(const {a,z} of scene.spans){
 assert(!wet(a)&&!wet(z));
 for(let k=1;k<10;k++)assert(wet(a.map((v,i)=>v+(z[i]-v)*k/10)));
}
console.log('roads 105, bridges 28, land endpoints 56, water samples 252');
(async()=>{
 const f=sharp('build/d22-paint/D2-2.webp');
 const m=await f.metadata();
 assert.equal(m.width,4992);assert.equal(m.height,4800);assert.equal(m.hasAlpha,false);
 await f.raw().toBuffer();
 console.log('full decode 4992 x 4800 opaque WebP');
})();
