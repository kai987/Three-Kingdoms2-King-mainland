'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
require('./curves.js');
const dir=path.resolve('build/border-slider/site');
const index=require(dir+'/arcs.json');
const current=require('../../gis/map-contract.json').survey.smoothingPercent;
const game=require(dir+'/../arcs.json');
assert.deepEqual(Object.keys(index),Object.keys(game));
const bytes=fs.readFileSync(dir+'/samples.bin');
const samples=new Float64Array(bytes.buffer,bytes.byteOffset,bytes.length/8);
const expand=BorderCurves.engine(index,samples);
const counts={arcs:Object.keys(index).length,steps:0,rounding:0,previous:{}};
for(let level=0;level<=100;level++){
 const output={};
 const check=level===50||level===75;
 if(check){
  require(path.resolve('build/han-autonomy/curves-'+level+'.js'));
  counts.previous[level]=0;
 }
 for(const [key,[line,maximum,offset,count]] of Object.entries(index)){
  const ctrl=BorderCurves.fit(samples,offset,count,level/100).map(n=>64*n);
  if(level===current)assert.deepEqual(ctrl.map(n=>n===0?0:n),game[key][1],key); // JSON stores -0 as 0.
  assert.deepEqual(ctrl.slice(0,2),line.slice(0,2).map(n=>2*n));
  assert.deepEqual(ctrl.slice(-2),line.slice(-2).map(n=>2*n));
  if(check||level===100){
   const selected=level===100?maximum:GameBorderCurves[key];
   if(selected){
    assert.equal(ctrl.length,selected.length);
    for(let i=0;i<ctrl.length;i++)if(ctrl[i]!==selected[i]){
     assert(Math.abs(ctrl[i]-selected[i])<=1);counts.rounding++;
    }
    if(check)counts.previous[level]++;
   }
  }
  if([0,1,50,65,75,99,100].includes(level)){
   const parts=expand([+key],level).slice(1).split(/[ L]/);
   const back=expand([-key],level).slice(1).split(/[ L]/);
   assert.equal(parts.length,back.length);
   for(let i=0;i<parts.length-2;i+=2){
    assert.equal(parts[i],back[back.length-i-4]);assert.equal(parts[i+1],back[back.length-i-3]);
   }
  }
  if(level>0&&level<100)output[key]=ctrl;
  counts.steps++;
 }
 if(process.argv.includes('--geometry'))fs.writeFileSync(dir+'/../level-'+level+'.json',JSON.stringify(output));
}
assert.equal(counts.rounding,0);
console.log(JSON.stringify(counts));
